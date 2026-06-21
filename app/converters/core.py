"""Nucleo de conversao baseado em fontTools.

Abre qualquer entrada sfnt (TTF/OTF/WOFF/WOFF2) ou EOT como um `TTFont` e
gera os formatos de saida em bytes. A conversao OTF(CFF) -> TTF(glyf) usa cu2qu.
"""
from __future__ import annotations

import copy
from io import BytesIO

from fontTools.ttLib import TTFont, newTable
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.cu2quPen import Cu2QuPen

from . import eot
from ..detect import DetectedFont, EOT, OTF, TTF, WOFF, WOFF2


CU2QU_MAX_ERR = 1.0   # erro maximo (em unidades de em) na conversao cubica->quadratica


def load_font(data: bytes, detected: DetectedFont) -> TTFont:
    """Carrega a fonte de entrada como TTFont, normalizando EOT."""
    if detected.fmt == EOT:
        data = eot.extract_sfnt_from_eot(data)
    font = TTFont(BytesIO(data))
    # Forca a leitura das tabelas principais agora para falhar cedo se corrompida
    _ = font.getGlyphOrder()
    return font


def is_cff(font: TTFont) -> bool:
    return font.sfntVersion == "OTTO" or "CFF " in font


# --------------------------------------------------------------------------- #
# Saidas
# --------------------------------------------------------------------------- #
def _save(font: TTFont, flavor: str | None) -> bytes:
    buf = BytesIO()
    font.flavor = flavor
    font.save(buf)
    font.flavor = None
    return buf.getvalue()


def to_woff2(font: TTFont) -> bytes:
    return _save(font, "woff2")


def to_woff(font: TTFont) -> bytes:
    return _save(font, "woff")


def to_sfnt(font: TTFont) -> bytes:
    """Salva como sfnt cru (TTF se glyf, OTF se CFF)."""
    return _save(font, None)


def to_ttf(font: TTFont) -> bytes:
    """Bytes TTF (outlines glyf). Converte de CFF via cu2qu se preciso."""
    if is_cff(font):
        ttf = otf_to_ttf(clone(font))
        return to_sfnt(ttf)
    return to_sfnt(font)


def to_otf(font: TTFont) -> bytes:
    """Bytes OTF. Suportado apenas quando a origem ja tem outlines CFF."""
    if not is_cff(font):
        raise ValueError(
            "Saida OTF nao suportada a partir de uma fonte TrueType (glyf). "
            "Reconstruir outlines CFF nao e confiavel; use TTF/WOFF/WOFF2."
        )
    return to_sfnt(font)


def to_eot(font: TTFont) -> bytes:
    """Bytes EOT-Lite. Requer outlines glyf; converte de CFF se preciso."""
    ttf_bytes = to_ttf(font)
    return eot.build_eot(ttf_bytes)


# --------------------------------------------------------------------------- #
# Conversao de outlines CFF -> glyf (cu2qu)
# --------------------------------------------------------------------------- #
def clone(font: TTFont) -> TTFont:
    """Copia profunda de um TTFont serializando/recarregando (seguro e barato)."""
    buf = BytesIO()
    flavor = font.flavor
    font.flavor = None
    font.save(buf)
    font.flavor = flavor
    buf.seek(0)
    return TTFont(buf)


def otf_to_ttf(font: TTFont, max_err: float = CU2QU_MAX_ERR) -> TTFont:
    """Converte uma fonte CFF para outlines TrueType (glyf) usando cu2qu.

    Aproximacao de curvas cubicas por quadraticas; perde hinting. Aceitavel
    para uso web.
    """
    if not is_cff(font):
        return font

    glyph_order = font.getGlyphOrder()
    glyph_set = font.getGlyphSet()

    glyf = newTable("glyf")
    glyf.glyphOrder = glyph_order
    glyphs = {}
    for name in glyph_order:
        pen = TTGlyphPen(glyph_set)
        cu2qu_pen = Cu2QuPen(pen, max_err, reverse_direction=True)
        glyph_set[name].draw(cu2qu_pen)
        glyphs[name] = pen.glyph()
    glyf.glyphs = glyphs
    font["glyf"] = glyf
    font["loca"] = newTable("loca")

    # maxp v1.0 (TrueType); os maximos de pontos/contornos sao recalculados
    # ao compilar a tabela glyf.
    maxp = newTable("maxp")
    maxp.tableVersion = 0x00010000
    maxp.numGlyphs = len(glyph_order)
    maxp.maxZones = 1
    maxp.maxTwilightPoints = 0
    maxp.maxStorage = 0
    maxp.maxFunctionDefs = 0
    maxp.maxInstructionDefs = 0
    maxp.maxStackElements = 0
    maxp.maxSizeOfInstructions = 0
    maxp.maxComponentElements = 0
    maxp.maxComponentDepth = 0
    font["maxp"] = maxp

    # post 3.0 (sem nomes de glifos) — valido e padrao para fontes web; evita
    # reconstruir as estruturas de nomes ao vir de uma origem CFF.
    if "post" in font:
        font["post"].formatType = 3.0

    for tag in ("CFF ", "VORG"):
        if tag in font:
            del font[tag]

    font.sfntVersion = "\x00\x01\x00\x00"
    return font
