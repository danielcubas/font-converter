"""Extracao de metadados de uma fonte para pre-preencher o @font-face."""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict

from fontTools.ttLib import TTFont


# Mapa nome -> peso CSS, usado para inferir o weight a partir do estilo
_WEIGHT_BY_NAME = {
    "thin": 100, "hairline": 100,
    "extralight": 200, "ultralight": 200,
    "light": 300,
    "regular": 400, "normal": 400, "book": 400, "": 400,
    "medium": 500,
    "semibold": 600, "demibold": 600,
    "bold": 700,
    "extrabold": 800, "ultrabold": 800,
    "black": 900, "heavy": 900,
}


@dataclass
class FontMetadata:
    family: str
    weight: int
    style: str          # "normal" | "italic"
    full_name: str
    slug: str           # nome de arquivo seguro derivado da family

    def to_dict(self) -> dict:
        return asdict(self)


def _name(font: TTFont, name_id: int) -> str:
    if "name" not in font:
        return ""
    rec = (
        font["name"].getName(name_id, 3, 1, 0x409)
        or font["name"].getName(name_id, 3, 1)
        or font["name"].getName(name_id, 1, 0)
    )
    return rec.toUnicode().strip() if rec else ""


def slugify(value: str, fallback: str = "font") -> str:
    """Gera um nome de arquivo seguro (sem espacos/caracteres especiais)."""
    value = re.sub(r"[^\w\s-]", "", value, flags=re.UNICODE).strip()
    value = re.sub(r"[\s_]+", "-", value)
    value = value.strip("-")
    return value or fallback


def safe_basename(filename: str, fallback: str = "font") -> str:
    """Nome-base do arquivo enviado, sem a extensao, para reusar nas saidas.

    Preserva o nome original (espacos, maiusculas, acentos) e apenas remove o
    que e perigoso para caminho/URL: componentes de diretorio, caracteres de
    controle e separadores. Ex.: "Minha Fonte.ttf" -> "Minha Fonte".
    """
    # Usa apenas o ultimo componente do caminho (protege contra traversal)
    name = filename.replace("\\", "/").split("/")[-1]
    # Remove a ultima extensao, se houver
    if "." in name:
        name = name.rsplit(".", 1)[0]
    # Remove caracteres de controle e separadores remanescentes
    name = re.sub(r"[\x00-\x1f/\\]", "", name)
    name = name.strip().strip(".")
    return name or fallback


def extract(font: TTFont) -> FontMetadata:
    family = _name(font, 16) or _name(font, 1) or "Minha Fonte"
    subfamily = (_name(font, 17) or _name(font, 2) or "Regular").lower()
    full_name = _name(font, 4) or f"{family} {subfamily}".strip()

    # Estilo (italico): OS/2 fsSelection bit 0 ou head macStyle bit 1
    italic = False
    if "OS/2" in font:
        italic = bool(int(getattr(font["OS/2"], "fsSelection", 0)) & 0x01)
    if not italic and "head" in font:
        italic = bool(int(getattr(font["head"], "macStyle", 0)) & 0x02)
    if "italic" in subfamily or "oblique" in subfamily:
        italic = True
    style = "italic" if italic else "normal"

    # Peso: OS/2 usWeightClass tem prioridade; senao infere pelo nome do estilo
    weight = 400
    if "OS/2" in font:
        weight = int(getattr(font["OS/2"], "usWeightClass", 400) or 400)
    else:
        key = subfamily.replace("italic", "").replace("oblique", "").strip()
        weight = _WEIGHT_BY_NAME.get(key, 400)
    weight = max(1, min(1000, weight))

    return FontMetadata(
        family=family,
        weight=weight,
        style=style,
        full_name=full_name,
        slug=slugify(family),
    )
