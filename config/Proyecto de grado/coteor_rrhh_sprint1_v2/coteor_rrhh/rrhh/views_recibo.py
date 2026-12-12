from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from . import pdf
from .forms import MESES
from .mixins import empleado_de_usuario
from .models import Empleado, PlanillaDetalle


def _empleados_permitidos(user):
    """Admin: todos. Empleado: solo él mismo. Cualquier otro rol: 403."""
    if user.has_perm("rrhh.ver_todos_recibos"):
        return Empleado.objects.all()
    propio = empleado_de_usuario(user)
    if user.has_perm("rrhh.ver_mi_recibo") and propio is not None:
        return Empleado.objects.filter(pk=propio.pk)
    raise PermissionDenied


@login_required
def recibo_form(request):
    empleados = _empleados_permitidos(request.user)
    hoy = timezone.localdate()
    mes_ant = hoy.month - 1 or 12
    return render(request, "rrhh/recibo/form.html", {
        "empleados": empleados, "meses": MESES, "mes_sel": mes_ant,
        "anio_sel": hoy.year if hoy.month > 1 else hoy.year - 1, "solo_uno": empleados.count() == 1
        and not request.user.has_perm("rrhh.ver_todos_recibos")})


@login_required
def recibo_pdf(request):
    permitidos = _empleados_permitidos(request.user)
    try:
        emp_id, mes, anio = int(request.GET["empleado"]), int(request.GET["mes"]), int(request.GET["anio"])
    except (KeyError, ValueError):
        messages.error(request, "Elige empleado, mes y año.")
        return redirect("recibo_form")
    empleado = get_object_or_404(Empleado, pk=emp_id)
    if not permitidos.filter(pk=empleado.pk).exists():
        raise PermissionDenied  # un empleado intentando ver el recibo de otro
    detalle = (PlanillaDetalle.objects.select_related("planilla", "empleado")
               .filter(empleado=empleado, planilla__mes=mes, planilla__anio=anio).first())
    if detalle is None:
        messages.error(request, "No hay planilla generada para ese empleado en ese mes.")
        return redirect("recibo_form")
    contenido = pdf.generar_recibo_pdf(detalle, mostrar_ci=request.user.has_perm("rrhh.ver_datos_sensibles")
                                       or request.user.has_perm("rrhh.ver_mi_recibo"))
    resp = HttpResponse(contenido, content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="recibo_{empleado.cedula}_{anio}-{mes:02d}.pdf"'
    return resp
