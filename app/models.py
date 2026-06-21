"""Schemas Pydantic da API."""
from __future__ import annotations

from pydantic import BaseModel


class FileResult(BaseModel):
    format: str          # woff2 | woff | ttf | otf | eot
    filename: str
    size: int            # bytes
    url: str             # endpoint de download


class ConvertResponse(BaseModel):
    job_id: str
    source_format: str
    source_outline: str          # glyf | cff | unknown
    detected: dict               # metadados detectados (family, weight, style, ...)
    files: list[FileResult]
    css: str
    zip_url: str
    notes: list[str]             # avisos (ex.: OTF indisponivel, CFF->TTF aproximado)
