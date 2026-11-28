# Reporte de limpieza y normalización

Se generaron CSV normalizados y `hackathon.db`. Los Excel fuente no se modificaron.
Los textos se recortaron y compactaron; semanas, cantidades y fechas se tiparon;
los periodos de curva se normalizaron en capitalización. Las participaciones
vacías de curva permanecen ausentes (no se convierten automáticamente a cero).

## Registros de entrada

| Fuente | Filas |
|---|---:|
| Asignacion bulbos | 463 |
| Bulbos x cama | 3 |
| Calendario | 4746 |
| Curvas | 1038 |
| Disponibilidad Fincas | 520 |
| Orden de fincas | 5 |
| Parametro de canastillas | 10 |
| Requerimiento | 1102 |
| Tipo de curva x sem Siembra | 179 |

## Validaciones

- Orden de fincas solo contiene 5 filas; confirmar si la cobertura por flor y finca es completa.
- Calibre 17-19 aparece en la asignación de bulbos, pero no tiene parámetro de bulbos por canastilla.
- Calibre 19-21 aparece en la asignación de bulbos, pero no tiene parámetro de bulbos por canastilla.

## Observaciones

- `Orden de fincas.xlsx` aporta 5 prioridades; confirmar que la cobertura es intencional antes de usarla para distribuir.
- Los duplicados por clave natural y las curvas cuya suma no se aproxime a 1 quedan reportados en `validation_issues.csv`; no se corrigen silenciosamente.
- Las dos plantillas de salida no se cargan como transacciones; se generan desde las tablas operativas al implementar los procesos.

## Contenido

- `schema.sql`: modelo relacional, restricciones y vistas de indicadores.
- `hackathon.db`: SQLite con fuentes normalizadas y tablas operativas vacías.
- `normalized_csv/`: exportación canónica de dimensiones y hechos cargados.
- `validation_issues.csv`: advertencias que requieren decisión o corrección.
- `load_data.py` y `extract_excel.ps1`: proceso reproducible de carga.
