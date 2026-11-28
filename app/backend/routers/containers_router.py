"""Alias del router de contenedores (nombre pedido en el brief de Porción C).

El contrato del equipo usa `routers/contenedores.py`; este módulo reexporta el mismo router
para montarlo indistintamente en main.py / servidores de desarrollo.
"""
from routers.contenedores import router  # noqa: F401

__all__ = ["router"]
