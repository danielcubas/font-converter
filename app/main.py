"""Aplicacao FastAPI: API de conversao + frontend estatico."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from . import bundle, converter
from .models import ConvertResponse, FileResult


MAX_UPLOAD_BYTES = 15 * 1024 * 1024     # 15 MB
STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(title="Font Converter", version="1.0.0")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/convert", response_model=ConvertResponse)
async def convert_endpoint(
    file: UploadFile = File(...),
    formats: str = Form(...),               # csv: "woff2,woff,ttf,otf,eot"
    family: str | None = Form(None),
    weight: int | None = Form(None),
    style: str | None = Form(None),
    font_display: str = Form("swap"),
    url_base: str = Form(""),
) -> ConvertResponse:
    data = await file.read()
    if not data:
        raise HTTPException(400, "Arquivo vazio.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Arquivo excede o limite de 15 MB.")

    fmt_list = [f.strip().lower() for f in formats.split(",") if f.strip()]
    opts = converter.ConvertOptions(
        formats=fmt_list,
        family=family or None,
        weight=weight,
        style=style or None,
        font_display=font_display or "swap",
        url_base=url_base or "",
    )

    try:
        result = converter.convert(data, file.filename or "font", opts)
    except converter.ConversionError as exc:
        raise HTTPException(400, str(exc)) from exc

    job_id = bundle.create_job(result.files, result.css)

    file_results = [
        FileResult(
            format=fmt,
            filename=name,
            size=len(blob),
            url=f"/api/download/{job_id}/{name}",
        )
        for fmt, (name, blob) in result.files.items()
    ]

    return ConvertResponse(
        job_id=job_id,
        source_format=result.detected.fmt,
        source_outline=result.detected.outline,
        detected=result.meta.to_dict(),
        files=file_results,
        css=result.css,
        zip_url=f"/api/download/{job_id}/fonts.zip",
        notes=result.notes,
    )


@app.get("/api/download/{job_id}/{filename}")
def download(job_id: str, filename: str) -> FileResponse:
    path = bundle.resolve(job_id, filename)
    if path is None:
        raise HTTPException(404, "Arquivo nao encontrado ou expirado.")
    return FileResponse(
        path,
        filename=filename,
        media_type="application/octet-stream",
    )


# Frontend estatico em "/"
if STATIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")
else:  # fallback util durante desenvolvimento sem assets
    @app.get("/")
    def _root() -> RedirectResponse:
        return RedirectResponse("/docs")
