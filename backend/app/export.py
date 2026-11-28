from __future__ import annotations

import csv
import io
from typing import Any

from openpyxl import Workbook

from .db import connect
from .validators import MASTER_CONFIG

EXPORT_TABLES = {
    **{key: value["table"] for key, value in MASTER_CONFIG.items()},
    "demand": "demand",
    "bulb-allocation": "bulb_allocation",
    "availability": "bed_availability",
}


def export_table(name: str, file_format: str = "xlsx") -> tuple[bytes, str]:
    table = EXPORT_TABLES.get(name)
    if not table:
        raise ValueError("Tabla de exportación no permitida.")
    with connect() as connection:
        cursor = connection.execute(f'SELECT * FROM "{table}"')
        headers = [column[0] for column in cursor.description]
        rows = cursor.fetchall()
    if file_format == "csv":
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerow(headers)
        writer.writerows([tuple(row) for row in rows])
        return stream.getvalue().encode("utf-8-sig"), "text/csv"
    book = Workbook()
    sheet = book.active
    sheet.title = table[:31]
    sheet.append(headers)
    for row in rows:
        sheet.append(list(row))
    output = io.BytesIO()
    book.save(output)
    return output.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
