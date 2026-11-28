# Contrato de API y datos (dueño: Persona A)

Base URL: `http://localhost:8000/api` (desde Angular se llama a `/api/...` gracias al proxy).
Todas las respuestas son JSON. Las listas se devuelven como arreglo de objetos con las claves exactas indicadas.
Semanas siempre como entero `AAAASS` (ej. 202720). Fechas como texto ISO `YYYY-MM-DD` (el front las muestra MM/DD/YYYY).

Mientras el motor real no esté listo, cada endpoint devuelve **datos mock con esta misma forma**.

## Datos e insumos (Persona A — `routers/datos.py`)
| Método | Ruta | Respuesta |
|---|---|---|
| POST | `/inputs/load` | `{ "loaded": [{"insumo": str, "archivo": str, "filas": int}], "alerts": Alert[] }` — lee la carpeta `Insumos/` |
| POST | `/inputs/upload` (multipart `file`) | igual que arriba, reemplaza un insumo |
| GET | `/inputs/{insumo}` | filas del insumo (maestro) |
| PUT | `/inputs/{insumo}` | body: filas completas → guarda y registra en bitácora |
| GET | `/alerts` | `Alert[]` |
| GET | `/session` | `{ "ultimo_plan": PlanRun \| null, "cambios": Cambio[] }` (últimos 20) |
| GET | `/export/{base}` | archivo `.xlsx` (`base` = `programa-siembra`, `solicitud-contenedores`, `saldo`, `alertas`, o cualquier insumo) |

Claves de `insumo`: `asignacion`, `canastillas`, `requerimiento`, `curvas`, `tipo_curva`, `disponibilidad`,
`orden_fincas`, `bulbos_cama`, `calendario`.

```
Alert   = { "nivel": "error"|"alerta"|"info", "insumo": str, "mensaje": str, "detalle": str }
Cambio  = { "fecha": "YYYY-MM-DDTHH:MM:SS", "accion": str, "detalle": str }
PlanRun = { "id": int, "fecha": str, "semana_corte": int|null, "cumplimiento_pct": float,
            "total_siembras": int, "total_contenedores": int }
```

## Siembras (Persona B — `routers/siembras.py`)
| Método | Ruta | Respuesta |
|---|---|---|
| POST | `/plan/run` body `{ "semana_corte": int\|null }` | `PlanRun` (ejecuta siembras **y luego** contenedores) |
| GET | `/plan/siembras` | `Siembra[]` |
| GET | `/plan/floracion` | `Floracion[]` (requerido vs proyectado por flor, color y semana) |

```
Siembra   = { "id": int, "LIRIO": str, "Fecha Siembra": str, "Semana Siembra": int, "Grupo Color": str,
              "VARIEDAD": str, "PROVEEDOR": str, "CALIBRES": str, "Crops": int, "Asignacion Bulbos": int,
              "Finca": str, "Camas": float, "Tipo Curva": str, "Curva Usada": str, "Congelada": bool }
Floracion = { "Flor": str, "Color": str, "Semana": int, "Requerido": float, "Proyectado": float, "Diferencia": float }
```
`Curva Usada` explica el respaldo aplicado, ej. `"El Recuerdo/ARBATAX/FRESCO"`, `"General/ARBATAX/ESTANDAR (R6,R8)"`.

## Contenedores (Persona C — `routers/contenedores.py`)
| Método | Ruta | Respuesta |
|---|---|---|
| GET | `/plan/contenedores` | `ContenedorLinea[]` (una fila por proveedor/variedad/calibre dentro del contenedor) |
| GET | `/contenedores/resumen` | `Contenedor[]` |
| PUT | `/contenedores/{numero}/real` body `{ "semana_llegada_real": int, "canastillas_reales": int, "estado": str, "observaciones": str }` | `Contenedor` |
| GET | `/saldo?modo=programado\|real` | `Saldo[]` |
| GET | `/rules` | `Regla[]` |

```
ContenedorLinea = { "LIRIO": str, "Semana Siembra": int, "Grupo Color": str, "VARIEDAD": str, "PROVEEDOR": str,
                    "CALIBRES": str, "Crops": int, "Asignacion Bulbos": int, "Numero de contenedor": int,
                    "Semana Llegada": int, "Finca llegada": str, "Canastillas": int }
Contenedor = { "Numero de contenedor": int, "Semana Llegada": int, "Finca llegada": str, "Canastillas": int,
               "Proveedores": str, "Semana Llegada Real": int|null, "Canastillas Reales": int|null,
               "Estado": "Programado"|"En tránsito"|"Llegó", "Diferencia Semanas": int|null, "Observaciones": str }
Saldo  = { "LIRIO": str, "VARIEDAD": str, "PROVEEDOR": str, "CALIBRES": str, "Asignacion Inicial": int,
           "Programado": int, "Real": int, "Saldo": int }
Regla  = { "codigo": "R1".."R8", "nombre": str, "cumple": bool, "violaciones": int, "detalle": str[] }
```

## KPIs (Persona D — `routers/kpis.py`)
`GET /kpis?flor=&color=&finca=&semana_desde=&semana_hasta=&variedad=&proveedor=&calibre=` (cada filtro acepta varios valores separados por coma)
```
{ "cumplimiento_pct": float, "requerido": float, "proyectado": float, "bulbos_programados": int,
  "contenedores": int, "canastillas": int, "uso_camas_pct": float, "saldo_bulbos": int,
  "serie_semanal": [{ "Semana": int, "Requerido": float, "Proyectado": float }],
  "camas_por_finca": [{ "Finca": str, "Semana": int, "Disponibles": float, "Usadas": float }],
  "contenedores_por_semana": [{ "Semana": int, "Contenedores": int, "Canastillas": int }],
  "opciones_filtro": { "flor": str[], "color": str[], "finca": str[], "variedad": str[], "proveedor": str[], "calibre": str[] } }
```

## Rutas Angular
| Menú | Ruta | Dueño |
|---|---|---|
| Inicio | `/` (bienvenida + últimos cambios) | A |
| Configuración › Carga de insumos | `/configuracion/carga` | A |
| Configuración › Alertas | `/configuracion/alertas` | A |
| Maestros › (un ítem por insumo) | `/maestros/:insumo` | A |
| Procesos › Programación | `/procesos/programacion` | B |
| Procesos › Reprogramación | `/procesos/reprogramacion` | B |
| Procesos › Seguimiento de contenedores | `/procesos/seguimiento` | C |
| Reportes › Dashboard | `/reportes/dashboard` | D |
| Reportes › Programa de siembra | `/reportes/programa-siembra` | B |
| Reportes › Solicitud de contenedores | `/reportes/solicitud-contenedores` | C |
| Reportes › Saldo de bulbos | `/reportes/saldo` | C |
| Reportes › Cumplimiento de reglas | `/reportes/reglas` | C |
