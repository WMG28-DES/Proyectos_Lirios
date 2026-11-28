"""Servidor de desarrollo para Personas B+C mientras no exista main.py.

Ejecutar desde app/backend:
  python -m uvicorn dev_server_c:app --reload --port 8000
"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from routers.contenedores import router as contenedores_router
from routers.siembras import router as siembras_router

app = FastAPI(title="Planeador contenedores + siembras (dev C)")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(siembras_router)
app.include_router(contenedores_router)


@app.get("/", include_in_schema=False)
def home():
    static = Path(__file__).parent / "dev_static" / "index_c.html"
    if static.exists():
        return FileResponse(static)
    return {"ok": True, "docs": "/docs"}
