# Frontend Angular — Porción C (Contenedores)

Pantallas:
- `/reportes/solicitud-contenedores`
- `/procesos/seguimiento`
- `/reportes/saldo`
- `/reportes/reglas`

## Cómo levantar

1. Backend (desde `app/backend`):
   ```
   python -m uvicorn dev_server_c:app --reload --port 8000
   ```
2. Frontend:
   ```
   npm install
   npm start
   ```
   Abre `http://localhost:4200` (proxy `/api` → `8000`).

Demo inmediata sin Angular: abre `http://localhost:8000/` con el servidor C.
