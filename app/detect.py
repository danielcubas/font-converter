"""Deteccao do formato de um arquivo de fonte a partir dos magic bytes.

Os formatos suportados como ENTRADA sao: ttf, otf, woff, woff2, eot.
A deteccao usa os bytes iniciais (sfnt version / assinatura do wrapper); a
extensao do arquivo e usada apenas como desempate/dica secundaria.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass


# Formatos reconhecidos
TTF = "ttf"
OTF = "otf"
WOFF = "woff"
WOFF2 = "woff2"
EOT = "eot"

# Conjunto de saidas possiveis oferecidas pela ferramenta
ALL_OUTPUTS = (WOFF2, WOFF, TTF, OTF, EOT)


class UnsupportedFontError(ValueError):
    """Arquivo nao reconhecido como uma fonte suportada."""


@dataclass(frozen=True)
class DetectedFont:
    fmt: str           # ttf | otf | woff | woff2 | eot
    outline: str       # "glyf" (quadratica) | "cff" (cubica) | "unknown"

    @property
    def is_cff(self) -> bool:
        return self.outline == "cff"


def _sfnt_outline(sfnt_version: bytes) -> str:
    """Mapeia o sfnt version (4 bytes) para o tipo de outline."""
    if sfnt_version == b"OTTO":
        return "cff"
    # 0x00010000 (TrueType) ou 'true'/'ttcf' -> glyf
    if sfnt_version in (b"\x00\x01\x00\x00", b"true", b"typ1"):
        return "glyf"
    return "unknown"


def detect(data: bytes, filename: str | None = None) -> DetectedFont:
    """Detecta o formato e o tipo de outline de uma fonte.

    Levanta UnsupportedFontError se nao reconhecer.
    """
    if len(data) < 16:
        raise UnsupportedFontError("Arquivo muito pequeno para ser uma fonte.")

    sig4 = data[:4]

    # WOFF / WOFF2: a assinatura tras o flavor do sfnt original nos bytes 4..8
    if sig4 == b"wOFF":
        flavor = data[4:8]
        return DetectedFont(WOFF, _sfnt_outline(flavor))
    if sig4 == b"wOF2":
        flavor = data[4:8]
        return DetectedFont(WOFF2, _sfnt_outline(flavor))

    # sfnt cru (TTF/OTF)
    outline = _sfnt_outline(sig4)
    if outline == "cff":
        return DetectedFont(OTF, "cff")
    if outline == "glyf":
        return DetectedFont(TTF, "glyf")

    # EOT: nao tem magic no inicio; e identificado pela estrutura do header.
    if _looks_like_eot(data):
        # O tipo de outline so e conhecido depois de extrair o sfnt embutido.
        return DetectedFont(EOT, "unknown")

    raise UnsupportedFontError(
        "Formato nao reconhecido. Envie um arquivo TTF, OTF, WOFF, WOFF2 ou EOT."
    )


def _looks_like_eot(data: bytes) -> bool:
    """Heuristica de header EOT: valida EOTSize, MagicNumber e Version."""
    if len(data) < 16:
        return False
    try:
        eot_size, font_data_size, version = struct.unpack_from("<III", data, 0)
    except struct.error:
        return False
    # EOTSize deve bater (aproximadamente) com o tamanho do arquivo
    if eot_size != len(data):
        return False
    if font_data_size == 0 or font_data_size >= eot_size:
        return False
    # MagicNumber = 0x504C ('LP') em offset 34 nas versoes 0x00010000/0x00020001/2
    magic = struct.unpack_from("<H", data, 34)[0]
    if magic != 0x504C:
        return False
    # Versao conhecida
    if version not in (0x00010000, 0x00020001, 0x00020002):
        return False
    return True
