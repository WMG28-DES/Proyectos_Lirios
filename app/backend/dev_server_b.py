"""Servidor de desarrollo SOLO para la Persona B mientras no exista main.py.

Ejecutar desde app/backend:  python -m uvicorn dev_server_b:app --reload --port 8000
"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from routers.siembras import router as siembras_router

app = FastAPI(title="Planeador de siembras (dev B)")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(siembras_router)


@app.get("/", include_in_schema=False)
def home():
    """Página de prueba visual (temporal, hasta que esté el frontend Angular)."""
    return FileResponse(Path(__file__).parent / "dev_static" / "index.html")
