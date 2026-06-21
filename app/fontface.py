"""Geracao do snippet @font-face "bulletproof"."""
from __future__ import annotations

from .detect import EOT, OTF, TTF, WOFF, WOFF2


# Ordem de prioridade dos formatos no `src` e o hint format() de cada um
_FORMAT_HINT = {
    WOFF2: "woff2",
    WOFF: "woff",
    TTF: "truetype",
    OTF: "opentype",
    EOT: "embedded-opentype",
}
# Ordem em que as fontes aparecem no src moderno
_SRC_ORDER = (WOFF2, WOFF, TTF, OTF)


def _join_url(base: str, filename: str) -> str:
    base = (base or "").strip()
    if not base:
        return filename
    if not base.endswith("/"):
        base += "/"
    return base + filename


def build_css(
    *,
    family: str,
    weight: int,
    style: str,
    font_display: str,
    url_base: str,
    files: dict[str, str],
) -> str:
    """Monta o bloco @font-face.

    `files` mapeia formato -> nome do arquivo gerado (ex.: {"woff2": "minha.woff2"}).
    Apenas os formatos presentes em `files` entram no CSS.
    """
    lines: list[str] = ["@font-face {"]
    lines.append(f"  font-family: '{family}';")

    has_eot = EOT in files
    if has_eot:
        # Linha exclusiva para o IE9 em modo de compatibilidade
        lines.append(f"  src: url('{_join_url(url_base, files[EOT])}');")

    src_parts: list[str] = []
    if has_eot:
        eot_url = _join_url(url_base, files[EOT])
        src_parts.append(f"url('{eot_url}?#iefix') format('embedded-opentype')")
    for fmt in _SRC_ORDER:
        if fmt in files:
            url = _join_url(url_base, files[fmt])
            src_parts.append(f"url('{url}') format('{_FORMAT_HINT[fmt]}')")

    if src_parts:
        joined = ",\n       ".join(src_parts)
        lines.append(f"  src: {joined};")

    lines.append(f"  font-weight: {weight};")
    lines.append(f"  font-style: {style};")
    lines.append(f"  font-display: {font_display};")
    lines.append("}")
    return "\n".join(lines) + "\n"
