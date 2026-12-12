from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from . import reportes
from .forms import MESES, BootstrapFormMixin
from .models import Planilla, PlanillaDetalle
from .signals import registrar_accion
from .utils import MESES_ES

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class ReporteForm(BootstrapFormMixin, forms.Form):
    tipo = forms.ChoiceField(choices=[("ovt", "OVT - Planilla de sueldos y salarios"),
                                      ("afp", "AFP - Aportes a las AFP"), ("cns", "CNS - Aportes a la Caja Nacional de Salud")],
                             label="Reporte")
    mes = forms.ChoiceField(choices=MESES)
    anio = forms.IntegerField(min_value=2000, max_value=2100, label="Año")
    personal = forms.ChoiceField(choices=[("TODOS", "Todo el personal"), ("PRODUCTIVO", "Solo productivo"),
                                          ("NO PRODUCTIVO", "Solo no productivo")], label="Personal")
    afp = forms.ChoiceField(choices=[("TODAS", "Ambas AFP (una hoja por AFP)"), ("PREVISION", "Previsión"), ("FUTURO", "Futuro")],
                            label="AFP", required=False)


@login_required
@permission_required("rrhh.ver_reportes", raise_exception=True)
def reporte_form(request):
    hoy = timezone.localdate()
    mes = hoy.month - 1 or 12
    form = ReporteForm(initial={"mes": mes, "anio": hoy.year if hoy.month > 1 else hoy.year - 1, "personal": "TODOS", "afp": "TODAS"})
    return render(request, "rrhh/reportes/form.html", {"form": form, "planillas": Planilla.objects.order_by("-anio", "-mes", "tipo")[:12]})


@login_required
@permission_required("rrhh.ver_reportes", raise_exception=True)
def reporte_descargar(request):
    form = ReporteForm(request.GET)
    if not form.is_valid():
        messages.error(request, "Revisa los datos del reporte.")
        return redirect("reportes_form")
    d = form.cleaned_data
    mes, anio, personal, tipo = int(d["mes"]), d["anio"], d["personal"], d["tipo"]
    detalles = PlanillaDetalle.objects.select_related("empleado", "planilla").filter(planilla__mes=mes, planilla__anio=anio)
    if personal != "TODOS":
        detalles = detalles.filter(planilla__tipo=personal)
    detalles = list(detalles)
    if not detalles:
        messages.error(request, f"No hay planilla generada para {MESES_ES[mes]} {anio}"
                                f"{'' if personal == 'TODOS' else ' (' + personal + ')'}. Genérala primero en Planilla.")
        return redirect("reportes_form")

    etiqueta = "Todo el personal" if personal == "TODOS" else personal.capitalize()
    ver_ci = request.user.has_perm("rrhh.ver_datos_sensibles")   # el Gerente ve la CI como ***
    sufijo = f"{anio}-{mes:02d}"
    if tipo == "ovt":
        contenido, nombre = reportes.reporte_ovt(detalles, mes, anio, etiqueta, ver_ci), f"OVT_{sufijo}.xlsx"
    elif tipo == "cns":
        contenido, nombre = reportes.reporte_cns(detalles, mes, anio, etiqueta, ver_ci), f"CNS_{sufijo}.xlsx"
    else:
        afp = d["afp"] or "TODAS"
        contenido = reportes.reporte_afp(detalles, mes, anio, etiqueta, afp, ver_ci)
        if contenido is None:
            messages.error(request, "No hay empleados de esa AFP en la planilla del periodo.")
            return redirect("reportes_form")
        nombre = f"AFP_{afp}_{sufijo}.xlsx"
    registrar_accion(request, f"Descargó reporte {tipo.upper()} {mes:02d}/{anio}", "reporte")
    resp = HttpResponse(contenido, content_type=XLSX)
    resp["Content-Disposition"] = f'attachment; filename="{nombre}"'
    return resp
