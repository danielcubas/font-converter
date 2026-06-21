"""Testes especificos de EOT: header, round-trip e rejeicao de comprimido."""
import struct

import pytest
from fontTools.ttLib import TTFont
from io import BytesIO

from app.detect import detect, EOT
from app.converters import core, eot
from app.converters.eot import (
    CompressedEotError, InvalidEotError, EOT_MAGIC, TTEMBED_TTCOMPRESSED,
    extract_sfnt_from_eot, build_eot,
)


def test_build_eot_header_fields(ttf_bytes):
    e = build_eot(ttf_bytes)
    eot_size, font_data_size, version, flags = struct.unpack_from("<IIII", e, 0)
    assert eot_size == len(e)
    assert font_data_size == len(ttf_bytes)
    assert flags == 0
    magic = struct.unpack_from("<H", e, 34)[0]
    assert magic == EOT_MAGIC


def test_eot_detected_as_eot(ttf_bytes):
    e = build_eot(ttf_bytes)
    assert detect(e).fmt == EOT


def test_extract_roundtrip(ttf_bytes):
    e = build_eot(ttf_bytes)
    sfnt = extract_sfnt_from_eot(e)
    assert sfnt[:4] == b"\x00\x01\x00\x00"
    font = TTFont(BytesIO(sfnt)); font.getGlyphOrder()
    assert len(font.getGlyphOrder()) == 3


def test_reject_compressed_eot(ttf_bytes):
    e = bytearray(build_eot(ttf_bytes))
    # liga a flag de compressao TTEMBED
    struct.pack_into("<I", e, 12, TTEMBED_TTCOMPRESSED)
    with pytest.raises(CompressedEotError):
        extract_sfnt_from_eot(bytes(e))


def test_reject_bad_size(ttf_bytes):
    e = bytearray(build_eot(ttf_bytes))
    struct.pack_into("<I", e, 0, len(e) + 100)   # EOTSize errado
    with pytest.raises(InvalidEotError):
        extract_sfnt_from_eot(bytes(e))


def test_eot_input_is_loadable(ttf_bytes):
    e = build_eot(ttf_bytes)
    font = core.load_font(e, detect(e))
    assert len(font.getGlyphOrder()) == 3
