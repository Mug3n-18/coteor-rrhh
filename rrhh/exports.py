"""Exportación de la planilla a Excel (OpenPyXL)."""
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .utils import MESES_ES

COLUMNAS = [  # (título, atributo del PlanillaDetalle, ancho)
    ("Haber básico", "haber_basico", 13), ("Bono antigüedad", "bono_antiguedad", 13),
    ("Horas extras", "horas_extras", 12), ("Recargo nocturno", "recargo_nocturno", 13),
    ("Feriados (x3)", "horas_extras_domingo", 12), ("Domingos (x2)", "domingos_trabajados", 12),
    ("Desc. sin goce", "descuento_sin_goce", 12), ("TOTAL GANADO", "total_ganado", 14),
    ("Jubilación 10%", "jubilacion_10", 13), ("Riesgo común 1,71%", "riesgo_comun_171", 13),
    ("Comisión AFP 0,5%", "comision_afp_05", 13), ("Aporte solidario 0,5%", "aporte_solidario_05", 13),
    ("RC-IVA", "rc_iva", 11), ("LÍQUIDO PAGABLE", "liquido_pagable", 15),
]


def planilla_a_excel(planilla, mostrar_ci=False):
    wb = Workbook()
    ws = wb.active
    ws.title = f"Planilla {planilla.mes:02d}-{planilla.anio}"
    verde = PatternFill("solid", fgColor="0E7C66")
    gris = PatternFill("solid", fgColor="E8ECF0")
    fino = Side(style="thin", color="B8C2CC")
    borde = Border(left=fino, right=fino, top=fino, bottom=fino)
    n_cols = 4 + len(COLUMNAS)

    ws["A1"] = "COTEOR R.L."
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = f"PLANILLA DE SUELDOS Y SALARIOS - {MESES_ES[planilla.mes].upper()} {planilla.anio} - PERSONAL {planilla.tipo}"
    ws["A2"].font = Font(bold=True, size=11)
    ws["A3"] = f"Generada por {planilla.generado_por.username} el {planilla.fecha_generacion:%d/%m/%Y %H:%M}"
    ws["A3"].font = Font(italic=True, size=9, color="555555")

    fila_cab = 5
    titulos = ["N°", "Apellidos y nombres", "C.I.", "Cargo"] + [c[0] for c in COLUMNAS]
    for i, t in enumerate(titulos, start=1):
        c = ws.cell(row=fila_cab, column=i, value=t)
        c.font, c.fill, c.border = Font(bold=True, color="FFFFFF", size=9), verde, borde
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[fila_cab].height = 32

    fila = fila_cab + 1
    detalles = list(planilla.detalles.select_related("empleado"))
    for n, d in enumerate(detalles, start=1):
        e = d.empleado
        ci = f"{e.cedula} {e.extension}" if mostrar_ci else "***"
        valores = [n, e.nombre_completo, ci, e.cargo] + [float(getattr(d, a)) for _, a, _ in COLUMNAS]
        for i, v in enumerate(valores, start=1):
            c = ws.cell(row=fila, column=i, value=v)
            c.border = borde
            c.font = Font(size=9)
            if i > 4:
                c.number_format = "#,##0.00"
        fila += 1

    ws.cell(row=fila, column=2, value="TOTALES").font = Font(bold=True)
    for j in range(5, n_cols + 1):
        letra = get_column_letter(j)
        c = ws.cell(row=fila, column=j, value=f"=SUM({letra}{fila_cab + 1}:{letra}{fila - 1})" if detalles else 0)
        c.number_format = "#,##0.00"
    for j in range(1, n_cols + 1):
        c = ws.cell(row=fila, column=j)
        c.font, c.fill, c.border = Font(bold=True, size=9), gris, borde

    anchos = [5, 34, 14, 22] + [c[2] for c in COLUMNAS]
    for i, w in enumerate(anchos, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = ws.cell(row=fila_cab + 1, column=3)
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
