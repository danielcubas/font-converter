"""Orquestracao da conversao: entrada -> formatos de saida + @font-face + bundle."""
from __future__ import annotations

from dataclasses import dataclass

from fontTools.ttLib import TTFont

from . import fontface, metadata
from .converters import core
from .converters.eot import CompressedEotError
from .detect import (
    ALL_OUTPUTS, DetectedFont, EOT, OTF, TTF, WOFF, WOFF2, detect,
)


# Funcoes geradoras por formato de saida
_GENERATORS = {
    WOFF2: core.to_woff2,
    WOFF: core.to_woff,
    TTF: core.to_ttf,
    OTF: core.to_otf,
    EOT: core.to_eot,
}


class ConversionError(ValueError):
    """Erro de conversao para reportar ao cliente (HTTP 400)."""


@dataclass
class ConvertOptions:
    formats: list[str]
    family: str | None = None
    weight: int | None = None
    style: str | None = None
    font_display: str = "swap"
    url_base: str = ""


@dataclass
class ConvertResult:
    detected: DetectedFont
    meta: metadata.FontMetadata
    files: dict[str, tuple[str, bytes]]   # formato -> (filename, bytes)
    css: str
    notes: list[str]


def convert(data: bytes, filename: str, opts: ConvertOptions) -> ConvertResult:
    # 1. Detecta formato
    try:
        detected = detect(data, filename)
    except ValueError as exc:        # UnsupportedFontError
        raise ConversionError(str(exc)) from exc

    # 2. Normaliza entrada -> TTFont
    try:
        font = core.load_font(data, detected)
    except CompressedEotError as exc:
        raise ConversionError(str(exc)) from exc
    except Exception as exc:  # arquivo corrompido / nao suportado
        raise ConversionError(f"Nao foi possivel ler a fonte: {exc}") from exc

    # Reavalia outline real (EOT so e conhecido apos extrair)
    real_outline = "cff" if core.is_cff(font) else "glyf"
    detected = DetectedFont(detected.fmt, real_outline)

    # 3. Metadados (com overrides do usuario)
    meta = metadata.extract(font)
    family = opts.family or meta.family
    weight = opts.weight if opts.weight is not None else meta.weight
    style = opts.style or meta.style
    slug = metadata.slugify(family, meta.slug)
    meta = metadata.FontMetadata(family, weight, style, meta.full_name, slug)

    # Nome-base dos arquivos de saida = nome do arquivo enviado (sem extensao),
    # para que todas as versoes convertidas tenham o mesmo nome da origem.
    base = metadata.safe_basename(filename, slug)

    # 4. Decide formatos: validos, sem duplicar o de entrada quando identico
    requested = [f for f in opts.formats if f in ALL_OUTPUTS]
    if not requested:
        raise ConversionError("Selecione ao menos um formato de saida.")

    notes: list[str] = []
    files: dict[str, tuple[str, bytes]] = {}

    for fmt in ALL_OUTPUTS:           # ordem estavel
        if fmt not in requested:
            continue
        # Pula regenerar o mesmo formato da entrada (reaproveita o original)
        if fmt == detected.fmt:
            files[fmt] = (f"{base}.{fmt}", data)
            continue
        try:
            blob = _GENERATORS[fmt](font)
        except ValueError as exc:
            # OTF a partir de glyf: indisponivel — vira aviso, nao erro fatal
            notes.append(str(exc))
            continue
        files[fmt] = (f"{base}.{fmt}", blob)

    if not files:
        raise ConversionError(
            "Nenhum formato pode ser gerado para esta fonte. "
            "Verifique as opcoes selecionadas."
        )

    # Avisos informativos
    if detected.outline == "cff" and TTF in files:
        notes.append(
            "TTF gerado a partir de outlines CFF via aproximacao (cu2qu); "
            "hinting nao e preservado."
        )

    # 5. @font-face
    css = fontface.build_css(
        family=family,
        weight=weight,
        style=style,
        font_display=opts.font_display or "swap",
        url_base=opts.url_base or "",
        files={fmt: name for fmt, (name, _) in files.items()},
    )

    return ConvertResult(detected=detected, meta=meta, files=files, css=css, notes=notes)
