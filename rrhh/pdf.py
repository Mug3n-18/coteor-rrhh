"""Recibo de sueldo en PDF: WeasyPrint (preferido) o ReportLab (respaldo sin dependencias del sistema)."""
from decimal import Decimal
from io import BytesIO

from django.conf import settings
from django.template.loader import render_to_string

from .utils import MESES_ES, monto_en_letras

COPIAS = ("ORIGINAL - EMPRESA", "COPIA - EMPLEADO")


def datos_recibo(detalle, mostrar_ci=True):
    e, p = detalle.empleado, detalle.planilla
    haberes = [("Sueldo básico", detalle.haber_basico), ("Antigüedad", detalle.bono_antiguedad),
               ("Horas extras", detalle.horas_extras), ("Recargo nocturno", detalle.recargo_nocturno),
               ("Domingos trabajados", detalle.domingos_trabajados), ("Feriados", detalle.horas_extras_domingo)]
    if detalle.descuento_sin_goce:
        haberes.append((f"Permisos sin goce ({detalle.dias_sin_goce} d)", -detalle.descuento_sin_goce))
    descuentos = [("Jubilación (10%)", detalle.jubilacion_10), ("Riesgo común (1,71%)", detalle.riesgo_comun_171),
                  ("Comisión AFP (0,5%)", detalle.comision_afp_05),
                  ("Aporte solidario (0,5%)", detalle.aporte_solidario_05), ("RC-IVA (13%)", detalle.rc_iva)]
    return {
        "empleado": e, "planilla": p, "detalle": detalle,
        "periodo": f"{MESES_ES[p.mes]} {p.anio}",
        "ci": f"{e.cedula} {e.extension}" if mostrar_ci else "***",
        "haberes": haberes, "descuentos": descuentos,
        "total_descuentos": sum((v for _, v in descuentos), Decimal("0")),
        "en_letras": monto_en_letras(detalle.liquido_pagable),
        "copias": COPIAS,
    }


def _fmt(x):
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _weasyprint(ctx, request=None):
    from weasyprint import HTML
    html = render_to_string("rrhh/recibo/recibo_pdf.html", ctx)
    return HTML(string=html).write_pdf()


def _reportlab(ctx):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    W, H = A4
    e, d = ctx["empleado"], ctx["detalle"]
    verde = (0.055, 0.486, 0.4)
    for i, etiqueta in enumerate(ctx["copias"]):
        top = H - 10 * mm - i * 142 * mm
        left, right = 12 * mm, W - 12 * mm
        mid = W / 2
        c.setStrokeColorRGB(*verde); c.setLineWidth(1)
        c.rect(left, top - 134 * mm, right - left, 134 * mm)
        c.setFillColorRGB(*verde); c.rect(left, top - 16 * mm, right - left, 16 * mm, fill=1, stroke=0)
        c.setFillColorRGB(1, 1, 1); c.setFont("Helvetica-Bold", 14)
        c.drawString(left + 4 * mm, top - 7 * mm, "COTEOR R.L.")
        c.setFont("Helvetica", 9); c.drawString(left + 4 * mm, top - 13 * mm, f"RECIBO DE SUELDO - {ctx['periodo']}")
        c.setFont("Helvetica-Bold", 8); c.drawRightString(right - 4 * mm, top - 7 * mm, etiqueta)
        c.setFillColorRGB(0, 0, 0); c.setFont("Helvetica", 9)
        y = top - 23 * mm
        c.drawString(left + 4 * mm, y, f"Empleado: {e.nombre_completo}"); c.drawString(mid + 4 * mm, y, f"C.I.: {ctx['ci']}")
        y -= 5 * mm
        c.drawString(left + 4 * mm, y, f"Cargo: {e.cargo}"); c.drawString(mid + 4 * mm, y, f"Ingreso: {e.fecha_ingreso:%d/%m/%Y}")
        y -= 5 * mm
        c.drawString(left + 4 * mm, y, f"AFP: {e.get_afp_display()}"); c.drawString(mid + 4 * mm, y, f"Tipo: {ctx['planilla'].tipo}")
        y -= 8 * mm
        c.setFont("Helvetica-Bold", 9); c.drawString(left + 4 * mm, y, "HABERES"); c.drawString(mid + 4 * mm, y, "DESCUENTOS")
        c.line(left + 4 * mm, y - 1.5 * mm, mid - 4 * mm, y - 1.5 * mm); c.line(mid + 4 * mm, y - 1.5 * mm, right - 4 * mm, y - 1.5 * mm)
        c.setFont("Helvetica", 9)
        y0 = y - 6 * mm
        for k, (n, v) in enumerate(ctx["haberes"]):
            c.drawString(left + 4 * mm, y0 - k * 5 * mm, n); c.drawRightString(mid - 4 * mm, y0 - k * 5 * mm, _fmt(v))
        for k, (n, v) in enumerate(ctx["descuentos"]):
            c.drawString(mid + 4 * mm, y0 - k * 5 * mm, n); c.drawRightString(right - 4 * mm, y0 - k * 5 * mm, _fmt(v))
        yt = y0 - 8 * 5 * mm
        c.setFont("Helvetica-Bold", 9)
        c.line(left + 4 * mm, yt + 3.5 * mm, mid - 4 * mm, yt + 3.5 * mm); c.line(mid + 4 * mm, yt + 3.5 * mm, right - 4 * mm, yt + 3.5 * mm)
        c.drawString(left + 4 * mm, yt, "TOTAL GANADO"); c.drawRightString(mid - 4 * mm, yt, _fmt(d.total_ganado))
        c.drawString(mid + 4 * mm, yt, "TOTAL DESCUENTOS"); c.drawRightString(right - 4 * mm, yt, _fmt(ctx["total_descuentos"]))
        yl = yt - 9 * mm
        c.setFillColorRGB(0.85, 0.94, 0.92); c.rect(left + 4 * mm, yl - 2.5 * mm, right - left - 8 * mm, 8 * mm, fill=1, stroke=0)
        c.setFillColorRGB(0, 0, 0); c.setFont("Helvetica-Bold", 11)
        c.drawString(left + 6 * mm, yl, "LIQUIDO PAGABLE (NETO)"); c.drawRightString(right - 6 * mm, yl, f"Bs {_fmt(d.liquido_pagable)}")
        c.setFont("Helvetica-Oblique", 8); c.drawString(left + 4 * mm, yl - 8 * mm, f"Son: {ctx['en_letras']}")
        ys = top - 124 * mm
        c.setLineWidth(0.5); c.line(left + 12 * mm, ys, mid - 12 * mm, ys); c.line(mid + 12 * mm, ys, right - 12 * mm, ys)
        c.setFont("Helvetica", 8)
        c.drawCentredString((left + mid) / 2, ys - 4 * mm, "Recibí conforme (firma del empleado)")
        c.drawCentredString((mid + right) / 2, ys - 4 * mm, "Por la empresa")
        if i == 0:
            c.setDash(3, 3); c.setStrokeColorRGB(0.6, 0.6, 0.6); c.line(5 * mm, top - 139 * mm, W - 5 * mm, top - 139 * mm); c.setDash()
    c.showPage(); c.save()
    return buf.getvalue()


def generar_recibo_pdf(detalle, mostrar_ci=True):
    ctx = datos_recibo(detalle, mostrar_ci)
    motor = getattr(settings, "RECIBO_PDF_ENGINE", "auto")
    if motor in ("auto", "weasyprint"):
        try:
            return _weasyprint(ctx)
        except Exception:  # librerías GTK/Pango ausentes (típico en Windows)
            if motor == "weasyprint":
                raise
    return _reportlab(ctx)
