"""Suporte a EOT (Embedded OpenType) em Python puro.

- Entrada: `extract_sfnt_from_eot` faz o "strip" do header EOT e devolve os bytes
  do sfnt (TTF/OTF) embutido. Rejeita EOTs comprimidos (MicroType Express / MTX),
  que nao podem ser descomprimidos em Python puro.
- Saida: `build_eot` gera um arquivo EOT-Lite (v1.1) a partir de bytes TTF, no
  formato aceito pelo IE9+ via @font-face `format('embedded-opentype')`.

Referencias: EOT-Lite File Format v1.1 (W3C www-font) e eotlitetool.py.
"""
from __future__ import annotations

import struct
from io import BytesIO

from fontTools.ttLib import TTFont


EOT_MAGIC = 0x504C            # 'LP'
EOT_VERSION = 0x00020001
DEFAULT_CHARSET = 0x01        # DEFAULT_CHARSET
# Flag de compressao TTEMBED (MicroType Express). Se ligada, nao suportamos.
TTEMBED_TTCOMPRESSED = 0x00000004


class CompressedEotError(ValueError):
    """EOT comprimido (MTX) — nao suportado em Python puro."""


class InvalidEotError(ValueError):
    """Header EOT invalido / corrompido."""


# --------------------------------------------------------------------------- #
# Entrada: EOT -> sfnt
# --------------------------------------------------------------------------- #
def extract_sfnt_from_eot(data: bytes) -> bytes:
    """Extrai os bytes do sfnt (TTF/OTF) embutidos em um EOT.

    O sfnt fica nos ultimos `FontDataSize` bytes, em offset `EOTSize - FontDataSize`.
    """
    if len(data) < 16:
        raise InvalidEotError("Arquivo EOT muito pequeno.")

    eot_size, font_data_size, version, flags = struct.unpack_from("<IIII", data, 0)

    if eot_size != len(data):
        raise InvalidEotError("EOTSize nao corresponde ao tamanho do arquivo.")
    if flags & TTEMBED_TTCOMPRESSED:
        raise CompressedEotError(
            "Este EOT esta comprimido (MicroType Express) e nao e suportado. "
            "Envie a fonte em TTF/OTF/WOFF/WOFF2, ou um EOT nao comprimido."
        )
    if font_data_size == 0 or font_data_size > eot_size:
        raise InvalidEotError("FontDataSize invalido no header EOT.")

    offset = eot_size - font_data_size
    sfnt = data[offset:offset + font_data_size]
    if len(sfnt) != font_data_size:
        raise InvalidEotError("Dados de fonte truncados no EOT.")
    # Valida que o que sobrou parece um sfnt
    if sfnt[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"typ1"):
        raise InvalidEotError("Os dados embutidos no EOT nao sao um sfnt valido.")
    return sfnt


# --------------------------------------------------------------------------- #
# Saida: TTF -> EOT-Lite
# --------------------------------------------------------------------------- #
def _utf16_name(font: TTFont, name_id: int) -> bytes:
    """Le um registro da tabela `name` e devolve em UTF-16LE."""
    name = font["name"]
    record = (
        name.getName(name_id, 3, 1, 0x409)   # Windows, Unicode BMP, en-US
        or name.getName(name_id, 3, 1)
        or name.getName(name_id, 0, 3)        # Unicode
        or name.getName(name_id, 1, 0)        # Mac Roman
    )
    if record is None:
        return b""
    return record.toUnicode().encode("utf-16-le")


def _packed_name(font: TTFont, name_id: int) -> bytes:
    """uint16 tamanho + bytes UTF-16LE + uint16 padding(0)."""
    raw = _utf16_name(font, name_id)
    return struct.pack("<H", len(raw)) + raw + struct.pack("<H", 0)


def build_eot(ttf_data: bytes) -> bytes:
    """Constroi um EOT-Lite a partir de bytes de uma fonte TTF (outlines glyf)."""
    font = TTFont(BytesIO(ttf_data))

    # Metadados de OS/2 e head (com defaults seguros)
    weight = 400
    fs_type = 0
    panose = b"\x00" * 10
    italic = 0
    if "OS/2" in font:
        os2 = font["OS/2"]
        weight = int(getattr(os2, "usWeightClass", 400) or 400)
        fs_type = int(getattr(os2, "fsType", 0) or 0) & 0xFFFF
        panose = _panose_bytes(os2)
    if "head" in font:
        mac_style = int(getattr(font["head"], "macStyle", 0) or 0)
        italic = 1 if (mac_style & 0x02) else 0
    checksum_adjustment = int(getattr(font.get("head"), "checkSumAdjustment", 0) or 0)

    font_data = ttf_data

    # Strings de nome (variaveis)
    names = (
        _packed_name(font, 1)   # Family
        + _packed_name(font, 2)  # Subfamily / Style
        + _packed_name(font, 5)  # Version
        + _packed_name(font, 4)  # Full name
    )

    # Header de tamanho fixo (antes do Padding1 e das strings)
    # Layout EOT-Lite, little-endian.
    fixed = struct.pack(
        "<"        # little-endian
        "I"        # EOTSize (preenchido depois)
        "I"        # FontDataSize
        "I"        # Version
        "I"        # Flags
        "10s"      # FontPANOSE
        "B"        # Charset
        "B"        # Italic
        "I"        # Weight
        "H"        # fsType
        "H"        # MagicNumber
        "I I I I"  # UnicodeRange1..4
        "I I"      # CodePageRange1..2
        "I"        # CheckSumAdjustment
        "I I I I"  # Reserved1..4
        "H",       # Padding1
        0,                     # EOTSize placeholder
        len(font_data),        # FontDataSize
        EOT_VERSION,
        0,                     # Flags (0 = EOT-Lite, sem compressao/subset)
        panose,
        DEFAULT_CHARSET,
        italic,
        weight,
        fs_type,
        EOT_MAGIC,
        0, 0, 0, 0,            # UnicodeRange
        0, 0,                  # CodePageRange
        checksum_adjustment,
        0, 0, 0, 0,            # Reserved
        0,                     # Padding1
    )

    body = fixed + names + font_data
    total = len(body)
    # Reescreve o EOTSize (primeiros 4 bytes) com o tamanho total real
    return struct.pack("<I", total) + body[4:]


def _panose_bytes(os2) -> bytes:
    """Extrai os 10 bytes PANOSE da tabela OS/2."""
    p = os2.panose
    values = [
        p.bFamilyType, p.bSerifStyle, p.bWeight, p.bProportion, p.bContrast,
        p.bStrokeVariation, p.bArmStyle, p.bLetterForm, p.bMidline, p.bXHeight,
    ]
    return bytes(int(v) & 0xFF for v in values)
