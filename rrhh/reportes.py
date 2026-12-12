"""
Reportes oficiales en Excel (OpenPyXL): OVT (Ministerio de Trabajo), AFP y CNS.
Cada reporte es una lista de columnas (título, valor, ancho, tipo, sumar): para ajustar el formato
oficial basta con editar COLUMNAS_OVT / COLUMNAS_AFP / COLUMNAS_CNS.
"""
from io import BytesIO

from django.conf import settings
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from . import services
from .utils import MESES_ES

EMPRESA = "COTEOR R.L."
AZUL = PatternFill("solid", fgColor="0A2540")
GRIS = PatternFill("solid", fgColor="E8ECF0")
_fino = Side(style="thin", color="9AA7B4")
BORDE = Border(left=_fino, right=_fino, top=_fino, bottom=_fino)
Q = services.q


# ----------------------------------------------------------------- helpers de datos
def _ci(d, ver):
    return d.empleado.cedula if ver else "***"


def _nombres(e):
    return " ".join(x for x in (e.nombre1, e.nombre2) if x)


def _haber_ganado(d):
    """Haber básico efectivamente ganado (descontados los días sin goce): así las columnas suman el Total ganado."""
    return d.haber_basico - d.descuento_sin_goce


def _afp_aporte(d):
    return d.jubilacion_10 + d.riesgo_comun_171 + d.comision_afp_05


def _total_desc(d):
    return d.jubilacion_10 + d.riesgo_comun_171 + d.comision_afp_05 + d.aporte_solidario_05 + d.rc_iva


def _patronal(d, tasa):
    return Q(d.total_ganado * tasa)


# Cada columna: (titulo, funcion(d, n, ver_ci), ancho, tipo, sumar)
COLUMNAS_OVT = [
    ("N°", lambda d, n, v: n, 5, "int", False),
    ("Carnet de identidad", lambda d, n, v: _ci(d, v), 14, "txt", False),
    ("Ext.", lambda d, n, v: d.empleado.extension if v else "", 6, "txt", False),
    ("Apellido paterno", lambda d, n, v: d.empleado.apellido1, 16, "txt", False),
    ("Apellido materno", lambda d, n, v: d.empleado.apellido2, 16, "txt", False),
    ("Nombres", lambda d, n, v: _nombres(d.empleado), 18, "txt", False),
    ("Nacionalidad", lambda d, n, v: settings.NACIONALIDAD_POR_DEFECTO, 13, "txt", False),
    ("Fecha de nacimiento", lambda d, n, v: d.empleado.fecha_nac, 12, "fecha", False),
    ("Sexo", lambda d, n, v: d.empleado.sexo, 6, "txt", False),
    ("Ocupación que desempeña", lambda d, n, v: d.empleado.cargo, 22, "txt", False),
    ("Fecha de ingreso", lambda d, n, v: d.empleado.fecha_ingreso, 12, "fecha", False),
    ("Días pagados", lambda d, n, v: 30 - d.dias_sin_goce, 8, "int", False),
    ("Haber básico", lambda d, n, v: _haber_ganado(d), 12, "num", True),
    ("Bono de antigüedad", lambda d, n, v: d.bono_antiguedad, 12, "num", True),
    ("Trabajo extraordinario y nocturno", lambda d, n, v: d.horas_extras + d.recargo_nocturno, 14, "num", True),
    ("Pago dominical y domingo trabajado", lambda d, n, v: d.domingos_trabajados + d.horas_extras_domingo, 14, "num", True),
    ("TOTAL GANADO", lambda d, n, v: d.total_ganado, 13, "num", True),
    ("AFP (10% + 1,71% + 0,5%)", lambda d, n, v: _afp_aporte(d), 13, "num", True),
    ("Aporte solidario 0,5%", lambda d, n, v: d.aporte_solidario_05, 12, "num", True),
    ("RC-IVA", lambda d, n, v: d.rc_iva, 11, "num", True),
    ("Otros descuentos", lambda d, n, v: Q(0), 11, "num", True),
    ("TOTAL DESCUENTOS", lambda d, n, v: _total_desc(d), 13, "num", True),
    ("LÍQUIDO PAGABLE", lambda d, n, v: d.liquido_pagable, 14, "num", True),
    ("Firma", lambda d, n, v: "", 20, "txt", False),
]

COLUMNAS_AFP = [
    ("N°", lambda d, n, v: n, 5, "int", False),
    ("Carnet de identidad", lambda d, n, v: _ci(d, v), 14, "txt", False),
    ("Ext.", lambda d, n, v: d.empleado.extension if v else "", 6, "txt", False),
    ("Apellidos", lambda d, n, v: f"{d.empleado.apellido1} {d.empleado.apellido2}".strip(), 26, "txt", False),
    ("Nombres", lambda d, n, v: _nombres(d.empleado), 18, "txt", False),
    ("Fecha de ingreso", lambda d, n, v: d.empleado.fecha_ingreso, 12, "fecha", False),
    ("Días cotizados", lambda d, n, v: 30 - d.dias_sin_goce, 9, "int", False),
    ("Total ganado (base de cotización)", lambda d, n, v: d.total_ganado, 15, "num", True),
    ("Jubilación 10%", lambda d, n, v: d.jubilacion_10, 12, "num", True),
    ("Riesgo común 1,71%", lambda d, n, v: d.riesgo_comun_171, 12, "num", True),
    ("Comisión AFP 0,5%", lambda d, n, v: d.comision_afp_05, 12, "num", True),
    ("Aporte solidario asegurado 0,5%", lambda d, n, v: d.aporte_solidario_05, 14, "num", True),
    ("TOTAL APORTE LABORAL", lambda d, n, v: d.jubilacion_10 + d.riesgo_comun_171 + d.comision_afp_05 + d.aporte_solidario_05, 14, "num", True),
    ("Riesgo profesional patronal 1,71%", lambda d, n, v: _patronal(d, services.PATRONAL_RIESGO), 14, "num", True),
    ("Aporte solidario patronal 3%", lambda d, n, v: _patronal(d, services.PATRONAL_SOLIDARIO), 14, "num", True),
    ("Pro-Vivienda patronal 2%", lambda d, n, v: _patronal(d, services.PATRONAL_PROVIVIENDA), 14, "num", True),
    ("TOTAL APORTE PATRONAL", lambda d, n, v: _patronal(d, services.PATRONAL_RIESGO) + _patronal(d, services.PATRONAL_SOLIDARIO)
     + _patronal(d, services.PATRONAL_PROVIVIENDA), 14, "num", True),
    ("TOTAL A DEPOSITAR", lambda d, n, v: d.jubilacion_10 + d.riesgo_comun_171 + d.comision_afp_05 + d.aporte_solidario_05
     + _patronal(d, services.PATRONAL_RIESGO) + _patronal(d, services.PATRONAL_SOLIDARIO) + _patronal(d, services.PATRONAL_PROVIVIENDA), 15, "num", True),
]

COLUMNAS_CNS = [
    ("N°", lambda d, n, v: n, 5, "int", False),
    ("Carnet de identidad", lambda d, n, v: _ci(d, v), 14, "txt", False),
    ("Ext.", lambda d, n, v: d.empleado.extension if v else "", 6, "txt", False),
    ("Apellidos", lambda d, n, v: f"{d.empleado.apellido1} {d.empleado.apellido2}".strip(), 26, "txt", False),
    ("Nombres", lambda d, n, v: _nombres(d.empleado), 18, "txt", False),
    ("Cargo", lambda d, n, v: d.empleado.cargo, 22, "txt", False),
    ("Fecha de ingreso", lambda d, n, v: d.empleado.fecha_ingreso, 12, "fecha", False),
    ("Días trabajados", lambda d, n, v: 30 - d.dias_sin_goce, 9, "int", False),
    ("Total ganado (base de cotización)", lambda d, n, v: d.total_ganado, 15, "num", True),
    ("Aporte patronal CNS 10%", lambda d, n, v: _patronal(d, services.PATRONAL_CNS), 15, "num", True),
]


# ----------------------------------------------------------------- construcción de hojas
def _hoja(ws, titulo, subtitulo, periodo, columnas, detalles, ver_ci):
    n_cols = len(columnas)
    ws["A1"] = EMPRESA
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = titulo
    ws["A2"].font = Font(bold=True, size=12)
    ws["A3"] = f"{subtitulo} · Periodo: {periodo}"
    ws["A3"].font = Font(size=10)
    datos_empresa = []
    if settings.EMPRESA_NIT:
        datos_empresa.append(f"NIT: {settings.EMPRESA_NIT}")
    if settings.EMPRESA_NRO_PATRONAL:
        datos_empresa.append(f"N° patronal: {settings.EMPRESA_NRO_PATRONAL}")
    if datos_empresa:
        ws["A4"] = " · ".join(datos_empresa)
        ws["A4"].font = Font(size=10)

    cab = 6
    for i, (t, _f, ancho, _tipo, _s) in enumerate(columnas, start=1):
        c = ws.cell(row=cab, column=i, value=t)
        c.font, c.fill, c.border = Font(bold=True, color="FFFFFF", size=9), AZUL, BORDE
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = ancho
    ws.row_dimensions[cab].height = 44

    fila = cab + 1
    for n, d in enumerate(detalles, start=1):
        for i, (_t, f, _a, tipo, _s) in enumerate(columnas, start=1):
            valor = f(d, n, ver_ci)
            if tipo == "num":
                valor = float(valor)
            c = ws.cell(row=fila, column=i, value=valor)
            c.border, c.font = BORDE, Font(size=9)
            if tipo == "num":
                c.number_format = "#,##0.00"
            elif tipo == "fecha":
                c.number_format = "DD/MM/YYYY"
                c.alignment = Alignment(horizontal="center")
            elif tipo == "int":
                c.alignment = Alignment(horizontal="center")
        fila += 1

    ultima = fila - 1
    ws.cell(row=fila, column=2, value="TOTALES")
    for i, (_t, _f, _a, _tipo, sumar) in enumerate(columnas, start=1):
        if sumar:
            c = ws.cell(row=fila, column=i, value=f"=SUM({get_column_letter(i)}{cab + 1}:{get_column_letter(i)}{ultima})")
            c.number_format = "#,##0.00"
    for i in range(1, n_cols + 1):
        c = ws.cell(row=fila, column=i)
        c.font, c.fill, c.border = Font(bold=True, size=9), GRIS, BORDE

    firmas = fila + 4
    for col, texto in ((2, "Elaborado por"), (max(4, n_cols // 2 - 1), "Revisado por"), (max(6, n_cols - 4), "Representante legal")):
        ws.cell(row=firmas, column=col, value="_______________________").alignment = Alignment(horizontal="center")
        ws.cell(row=firmas + 1, column=col, value=texto).alignment = Alignment(horizontal="center")
    ws.freeze_panes = ws.cell(row=cab + 1, column=4)
    ws.print_title_rows = f"{cab}:{cab}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_LEGAL if hasattr(ws, "PAPERSIZE_LEGAL") else 5
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_options.horizontalCentered = True


def _bytes(wb):
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _ordenar(detalles):
    return sorted(detalles, key=lambda d: (d.empleado.apellido1, d.empleado.apellido2, d.empleado.nombre1))


def reporte_ovt(detalles, mes, anio, etiqueta_personal, ver_ci):
    wb = Workbook()
    ws = wb.active
    ws.title = f"OVT {mes:02d}-{anio}"
    _hoja(ws, "PLANILLA DE SUELDOS Y SALARIOS - OVT (Ministerio de Trabajo, Empleo y Previsión Social)",
          f"Personal: {etiqueta_personal}", f"{MESES_ES[mes]} {anio}", COLUMNAS_OVT, _ordenar(detalles), ver_ci)
    return _bytes(wb)


def reporte_afp(detalles, mes, anio, etiqueta_personal, afp, ver_ci):
    """afp = 'PREVISION' | 'FUTURO' | 'TODAS' (una hoja por AFP). Devuelve None si no hay empleados."""
    wb = Workbook()
    wb.remove(wb.active)
    nombres = {"PREVISION": "Previsión", "FUTURO": "Futuro"}
    for codigo in (("PREVISION", "FUTURO") if afp == "TODAS" else (afp,)):
        grupo = [d for d in detalles if d.empleado.afp == codigo]
        if not grupo:
            continue
        ws = wb.create_sheet(f"AFP {nombres[codigo]}")
        _hoja(ws, f"PLANILLA DE APORTES - AFP {nombres[codigo].upper()}", f"Personal: {etiqueta_personal}",
              f"{MESES_ES[mes]} {anio}", COLUMNAS_AFP, _ordenar(grupo), ver_ci)
    return _bytes(wb) if wb.sheetnames else None


def reporte_cns(detalles, mes, anio, etiqueta_personal, ver_ci):
    wb = Workbook()
    ws = wb.active
    ws.title = f"CNS {mes:02d}-{anio}"
    _hoja(ws, "PLANILLA DE APORTES - CAJA NACIONAL DE SALUD (CNS)", f"Personal: {etiqueta_personal}",
          f"{MESES_ES[mes]} {anio}", COLUMNAS_CNS, _ordenar(detalles), ver_ci)
    return _bytes(wb)
