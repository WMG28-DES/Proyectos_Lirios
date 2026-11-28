# Hackathon IDEA — Planeador de contenedores y siembras de lirio (Grupo 1)

Herramienta **local** (localhost) que, con la oferta de bulbos, las camas de las fincas y las curvas de cosecha,
programa qué contenedores traer, cuándo sembrar y en qué finca para cubrir el requerimiento semanal de ventas.
En la demo **solo se califica lo que se ve funcionando en localhost**. Tiempo total: 4 horas.

- Guía del reto: `Hackathon_IDEA_Guia_y_Calificacion.pdf`
- Lineamientos de diseño: `lineamientos diseno.pdf`
- Insumos (Excel, 1 hoja cada uno): `Insumos/`
- Contrato de API y de datos: `CONTRATO.md` (lo edita solo la Persona A)

## Stack
- Backend: Python 3.12 + FastAPI + pandas + openpyxl + SQLite (`app/backend`, puerto 8000)
- Frontend: Angular 18 standalone + AG Grid + ng2-charts + bootstrap-icons (`app/frontend`, puerto 4200, proxy `/api` → 8000)
- Levantar todo: `app/run.bat`

## Dueños de archivos (no editar archivos de otro; pedir cambios por chat)
| Persona | Backend | Frontend |
|---|---|---|
| A | `main.py`, `db.py`, `schema.sql`, `loader.py`, `validators.py`, `export.py`, `routers/datos.py` | shell, menú, `app.routes.ts`, `shared/`, `configuracion/`, `maestros/` |
| B | `curves.py`, `planting.py`, `routers/siembras.py` | `procesos/programacion`, `procesos/reprogramacion`, `reportes/programa-siembra` |
| C | `containers.py`, `rules_check.py`, `routers/contenedores.py` | `procesos/seguimiento-contenedores`, `reportes/solicitud-contenedores`, `reportes/saldo-bulbos`, `reportes/cumplimiento-reglas` |
| D | `routers/kpis.py` | `reportes/dashboard`, revisión de diseño de todas las pantallas |

Git: una rama por persona (`feat/datos`, `feat/siembras`, `feat/contenedores`, `feat/kpis`), merge a `main` cada ~45 min.

## Reglas de negocio (obligatorias, se verifican en `rules_check.py`)
1. R1 Bulbos de **menor calibre llegan primero** (10-12 es el más pequeño).
2. R2 Destino: siembras de **El Recuerdo y Los Papiros → llegan a El Recuerdo**; siembras de **Malajin → Malajin**.
3. R3 Máximo **1.050 canastillas por contenedor** (canastillas = ceil(bulbos / Bulbos x Canastilla del calibre)).
4. R4 Cada proveedor dentro de un contenedor: **mínimo 250 canastillas** (ideal > 300).
5. R5 Un contenedor **no puede pasar más de 7 semanas** entre su llegada y su uso en siembra.
6. R6 Si no hay curva de la variedad para el periodo de la semana de siembra → usar curva **ESTANDAR**.
7. R7 **No se siembra sábado ni domingo** (usar Calendario; la semana empieza el lunes).
8. R8 Si la finca no existe en Curvas → usar la curva de la finca **«General»**.

## Hallazgos en los datos (tenerlos en cuenta en todo el código)
- Detectar cada insumo **por sus columnas, no por el nombre del archivo** (los archivos originales venían
  intercambiados; ya se corrigieron, pero el cargador debe ser robusto). Si falta Bulbos x cama → alerta y
  valores por defecto del PDF: L.A. = 3600, ORIENTAL = 2200, ORIENTAL DB = 2200 (editables en Maestros).
- `Tipo de curva x sem Siembra.xlsx`: columnas `Flor, Semana Siembra, Tipo, Crops`; solo semanas 202703–202811;
  cruzar por flor + semana + crop del lote (la asignación es crop 2026). Sin fila → ESTANDAR (R6).
- Calibres **17-19 y 19-21** están en Asignación pero no en Parámetro de canastillas → alerta.
- **13 variedades sin curva** → alerta; supuesto: curva promedio de la flor en finca General.
- Colores: Requerimiento en MAYÚSCULAS vs `Grupo Color` mixto → normalizar con `upper()` y quitar espacios alrededor de `-`.
  Equivalencias definidas por el negocio (Grupo Color de la asignación → Color del requerimiento), en `COLOR_ALIAS` de `planting.py`:
  Bicolor Orange → BICOLOR HOT PINK - ORANGE · Bicolor White → BICOLOR WHITE-BURGUNDY ·
  Bicolor Yellow → BICOLOR YELLOW - BURGUNDY · Bicolor Pink → BICOLOR PINK-BURGUNDY · Bicolor White-Pink → BICOLOR.
  Si aparece otro color con demanda y sin oferta → alerta.
- `Periodo` en Curvas mezcla mayúsculas (Estandar/ESTANDAR, Fresco/FRESCO) → normalizar a MAYÚSCULAS sin tilde.
- Curvas: `D. INIC.` = días desde siembra al primer día de cosecha; columnas `1..30` = % diario; `% APROV` = tallos por bulbo.
- Calendario: `Fecha` viene como serial de Excel (días desde 1899-12-30); `semana` = AAAASS.
- Requerimiento: semanas 202720–202822. Disponibilidad de camas: 202701–202852.

## Convenciones
- Interfaz en **español** con buena ortografía; nombres de tablas SQLite en **inglés**.
- Fechas en pantalla **MM/DD/YYYY**; hora 12 h con AM/PM; cifras `1,213,390.00` (miles con coma, decimales con punto).
- Diseño: Open Sans 13px; color principal `#1CA5B8`; secundario `#E44E9D`; gris `#C4D0D9`; rojo `#D73D32`;
  alerta `#F29F05`; info `#55B3D9`; éxito `#57A641`; filas de tabla alternas `#FFFFFF` / `#E2F6F6`.
- Usar SIEMPRE los componentes de `shared/` (tabla, modal, botones). No crear estilos propios por pantalla.
- Menú agrupado en: Configuración · Maestros · Procesos · Reportes. Breadcrumb bajo la cabecera.
- Mensajes al usuario en modales: Alerta, Error, Informativo, Exitoso (texto «Aceptar» en el botón).
