# Hackathon IDEA · Gestión de insumos y maestros

Aplicación local para carga/validación de insumos, alertas de parámetros y mantenimiento de maestros.

## Tecnologías

- Backend: FastAPI, SQLite y openpyxl.
- Frontend: Angular 21, AG Grid y SCSS.
- Base inicial y modelo: `database/schema.sql` y `database/output/hackathon.db`.

## Ejecución en Windows

1. Instala Python 3.11 o superior, Node.js 20.19+ y npm.
2. Ejecuta `run.bat` desde la raíz.
3. Abre `http://127.0.0.1:4200`; la API y documentación están en `http://127.0.0.1:8000/docs`.

También puedes iniciar cada parte por separado:

```powershell
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

En otra terminal:

```powershell
cd frontend
npm install
npm start -- --host 127.0.0.1
```

## Incluye

- Shell compartido: navegación, breadcrumb, bienvenida y últimos cambios.
- Configuración: carga de los nueve Excel de entrada, validación de encabezados y reconstrucción de SQLite.
- Alertas: calibres sin capacidad de canastilla, cobertura de prioridades y parámetros de curva/cama.
- Maestros: flores, fincas, proveedores, bulbos por canastilla, bulbos por cama y orden de fincas.
- Tabla reutilizable AG Grid, modales reutilizables y pipes de fecha/número.
- Exportación de maestros e insumos a Excel/CSV.

La carga de un Excel se valida antes de sustituir la base activa. Los archivos fuente en `Insumos/` no se modifican; los archivos aceptados se guardan en `backend/uploads/` y se usan como reemplazos en cargas siguientes.

## Alcance actual

Este vertical entrega el shell y los módulos de configuración/maestros. No implementa todavía el algoritmo de programación de siembras ni de contenedores. El esquema relacional incluye esas entidades para el siguiente vertical.

## API

- `GET /api/health`, `/api/summary`, `/api/changes/latest`
- `GET /api/insumos`, `POST /api/insumos/{filename}`, `POST /api/insumos/{filename}/validar`
- `GET /api/alerts`
- `GET|POST|PUT /api/masters/{entity}`, `DELETE /api/masters/{entity}?key=...`
- `GET /api/export/{entity}?format=xlsx|csv`

