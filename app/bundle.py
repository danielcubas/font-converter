"""Armazenamento temporario de jobs e empacotamento em ZIP.

Cada conversao gera um job_id (uuid) com um diretorio em um TMP base. Os
arquivos convertidos, o CSS e o ZIP ficam la ate expirarem (TTL) e serem
limpos pela proxima requisicao.
"""
from __future__ import annotations

import shutil
import tempfile
import time
import uuid
import zipfile
from pathlib import Path


JOB_TTL_SECONDS = 3600          # 1 hora
_BASE = Path(tempfile.gettempdir()) / "font-converter-jobs"


def _base_dir() -> Path:
    _BASE.mkdir(parents=True, exist_ok=True)
    return _BASE


def create_job(files: dict[str, tuple[str, bytes]], css: str) -> str:
    """Persiste os arquivos + css + zip num diretorio de job. Retorna job_id."""
    cleanup_expired()
    job_id = uuid.uuid4().hex
    job_dir = _base_dir() / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    written: list[tuple[str, Path]] = []
    for _fmt, (filename, blob) in files.items():
        path = job_dir / filename
        path.write_bytes(blob)
        written.append((filename, path))

    css_path = job_dir / "fontface.css"
    css_path.write_text(css, encoding="utf-8")
    written.append(("fontface.css", css_path))

    # ZIP com tudo
    zip_path = job_dir / "fonts.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for arcname, path in written:
            zf.write(path, arcname)

    return job_id


def resolve(job_id: str, filename: str) -> Path | None:
    """Resolve um arquivo dentro de um job, com protecao contra path traversal."""
    if not _safe_id(job_id):
        return None
    job_dir = (_base_dir() / job_id).resolve()
    base = _base_dir().resolve()
    if base not in job_dir.parents and job_dir != base:
        return None
    target = (job_dir / filename).resolve()
    if job_dir not in target.parents:
        return None
    if target.is_file():
        return target
    return None


def zip_path(job_id: str) -> Path | None:
    return resolve(job_id, "fonts.zip")


def _safe_id(job_id: str) -> bool:
    return bool(job_id) and all(c in "0123456789abcdef" for c in job_id)


def cleanup_expired(now: float | None = None) -> None:
    base = _base_dir()
    cutoff = (now or time.time()) - JOB_TTL_SECONDS
    for child in base.iterdir():
        try:
            if child.is_dir() and child.stat().st_mtime < cutoff:
                shutil.rmtree(child, ignore_errors=True)
        except OSError:
            continue
