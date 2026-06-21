"""Testes da geracao de @font-face e da orquestracao de conversao."""
import pytest

from app import fontface
from app.detect import EOT, OTF, TTF, WOFF, WOFF2
from app import converter


def test_src_order_and_eot_blocks():
    css = fontface.build_css(
        family="My Font", weight=700, style="italic", font_display="swap",
        url_base="../fonts/",
        files={WOFF2: "f.woff2", WOFF: "f.woff", TTF: "f.ttf", EOT: "f.eot"},
    )
    assert "font-family: 'My Font'" in css
    assert "src: url('../fonts/f.eot');" in css                       # linha IE9
    assert "url('../fonts/f.eot?#iefix') format('embedded-opentype')" in css
    # ordem moderna: woff2 antes de woff antes de ttf
    assert css.index("woff2") < css.index("format('woff')") < css.index("truetype")
    assert "font-weight: 700" in css
    assert "font-style: italic" in css
    assert "font-display: swap" in css


def test_no_eot_block_when_absent():
    css = fontface.build_css(
        family="F", weight=400, style="normal", font_display="auto",
        url_base="", files={WOFF2: "f.woff2"},
    )
    assert "embedded-opentype" not in css
    assert "?#iefix" not in css
    assert "url('f.woff2') format('woff2')" in css


def test_url_base_normalization():
    css = fontface.build_css(
        family="F", weight=400, style="normal", font_display="swap",
        url_base="/static/fonts", files={WOFF: "f.woff"},
    )
    assert "url('/static/fonts/f.woff')" in css


# --- orquestracao ---

def test_convert_ttf_skips_otf_with_note(ttf_bytes):
    opts = converter.ConvertOptions(formats=[WOFF2, WOFF, TTF, OTF, EOT])
    res = converter.convert(ttf_bytes, "test.ttf", opts)
    fmts = set(res.files.keys())
    assert fmts == {WOFF2, WOFF, TTF, EOT}        # OTF ausente
    assert any("OTF" in n for n in res.notes)


def test_convert_otf_full_with_cff_note(otf_bytes):
    opts = converter.ConvertOptions(formats=[WOFF2, WOFF, TTF, OTF, EOT])
    res = converter.convert(otf_bytes, "test.otf", opts)
    assert set(res.files.keys()) == {WOFF2, WOFF, TTF, OTF, EOT}
    assert any("cu2qu" in n for n in res.notes)


def test_convert_reuses_source_format(ttf_bytes):
    opts = converter.ConvertOptions(formats=[TTF])
    res = converter.convert(ttf_bytes, "test.ttf", opts)
    # TTF de saida e identico aos bytes de entrada (reaproveitado)
    assert res.files[TTF][1] == ttf_bytes


def test_convert_overrides(ttf_bytes):
    opts = converter.ConvertOptions(
        formats=[WOFF2], family="Custom Name", weight=900, style="italic",
    )
    res = converter.convert(ttf_bytes, "test.ttf", opts)
    # family/weight/style afetam o CSS, mas NAO o nome do arquivo
    assert res.meta.family == "Custom Name"
    assert "font-family: 'Custom Name'" in res.css
    assert "font-weight: 900" in res.css


def test_output_filenames_match_uploaded_name(ttf_bytes):
    """Os arquivos convertidos herdam o nome do arquivo enviado (sem extensao)."""
    opts = converter.ConvertOptions(formats=[WOFF2, WOFF, TTF, EOT])
    res = converter.convert(ttf_bytes, "MeuArquivo-Bold.ttf", opts)
    assert res.files[WOFF2][0] == "MeuArquivo-Bold.woff2"
    assert res.files[WOFF][0] == "MeuArquivo-Bold.woff"
    assert res.files[TTF][0] == "MeuArquivo-Bold.ttf"
    assert res.files[EOT][0] == "MeuArquivo-Bold.eot"
    # e o @font-face referencia esses mesmos nomes
    assert "url('MeuArquivo-Bold.woff2')" in res.css


def test_output_filename_preserves_spaces_and_strips_path(ttf_bytes):
    opts = converter.ConvertOptions(formats=[WOFF2])
    # nome com espacos e um "caminho" embutido (protecao contra traversal)
    res = converter.convert(ttf_bytes, "../../Minha Fonte.ttf", opts)
    assert res.files[WOFF2][0] == "Minha Fonte.woff2"


def test_convert_rejects_non_font():
    with pytest.raises(converter.ConversionError):
        converter.convert(b"this is not a font at all really", "x.ttf",
                          converter.ConvertOptions(formats=[WOFF2]))


def test_convert_requires_a_format(ttf_bytes):
    with pytest.raises(converter.ConversionError):
        converter.convert(ttf_bytes, "x.ttf", converter.ConvertOptions(formats=[]))
