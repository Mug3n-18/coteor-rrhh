from datetime import timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from .forms import EmpleadoForm
from .models import Auditoria, Empleado, Permiso, Planilla


# ------------------------------------------------------------------ Dashboard
@login_required
def dashboard(request):
    ctx = {"puede_ver_panel": request.user.has_perm("rrhh.ver_dashboard")}
    if ctx["puede_ver_panel"]:
        hoy = timezone.localdate()
        activos = Empleado.objects.filter(estado="ACTIVO")
        ctx.update(
            total_activos=activos.count(),
            planilla_mes=Planilla.objects.filter(mes=hoy.month, anio=hoy.year)
            .aggregate(t=Sum("liquido_pagable"))["t"],
            permisos_pendientes=Permiso.objects.filter(estado="Pendiente").count(),
            cumpleanios=sorted(activos.filter(fecha_nac__month=hoy.month), key=lambda e: e.fecha_nac.day),
            contratos_por_vencer=activos.filter(
                fecha_fin_contrato__range=(hoy, hoy + timedelta(days=settings.DIAS_ALERTA_CONTRATO))
            ).order_by("fecha_fin_contrato"),
            hoy=hoy,
        )
        if request.user.has_perm("rrhh.view_auditoria"):
            ctx["actividad"] = Auditoria.objects.select_related("usuario")[:6]
    return render(request, "rrhh/dashboard.html", ctx)


# ------------------------------------------------------------------ Empleados
class EmpleadoListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    model = Empleado
    permission_required = "rrhh.view_empleado"
    paginate_by = 10
    context_object_name = "empleados"

    def get_template_names(self):
        if self.request.headers.get("HX-Request"):
            return ["rrhh/empleado/_tabla.html"]  # HTMX: solo la tabla
        return ["rrhh/empleado/list.html"]

    def get_queryset(self):
        qs = super().get_queryset()
        q = self.request.GET.get("q", "").strip()
        estado = self.request.GET.get("estado", "ACTIVO")
        if estado in ("ACTIVO", "INACTIVO"):
            qs = qs.filter(estado=estado)
        for termino in q.split():
            qs = qs.filter(
                Q(nombre1__icontains=termino) | Q(nombre2__icontains=termino)
                | Q(apellido1__icontains=termino) | Q(apellido2__icontains=termino)
                | Q(cedula__icontains=termino)
            )
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        q = self.request.GET.get("q", "").strip()
        estado = self.request.GET.get("estado", "ACTIVO")
        ctx.update(q=q, estado=estado, qs_base=urlencode({"q": q, "estado": estado}))
        return ctx


class EmpleadoDetailView(LoginRequiredMixin, PermissionRequiredMixin, DetailView):
    model = Empleado
    permission_required = "rrhh.view_empleado"
    template_name = "rrhh/empleado/detail.html"


class EmpleadoCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    model = Empleado
    form_class = EmpleadoForm
    permission_required = "rrhh.add_empleado"
    template_name = "rrhh/empleado/form.html"
    extra_context = {"titulo": "Nuevo empleado"}

    def get_success_url(self):
        return reverse_lazy("empleado_detail", args=[self.object.pk])

    def form_valid(self, form):
        messages.success(self.request, "Empleado registrado correctamente.")
        return super().form_valid(form)


class EmpleadoUpdateView(LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    model = Empleado
    form_class = EmpleadoForm
    permission_required = "rrhh.change_empleado"
    template_name = "rrhh/empleado/form.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["titulo"] = f"Editar: {self.object.nombre_completo}"
        return ctx

    def get_success_url(self):
        return reverse_lazy("empleado_detail", args=[self.object.pk])

    def form_valid(self, form):
        messages.success(self.request, "Datos actualizados.")
        return super().form_valid(form)


class EmpleadoEstadoView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Dar de baja / reactivar. NUNCA elimina: solo cambia `estado`."""
    permission_required = "rrhh.dar_baja_empleado"
    nuevo_estado = "INACTIVO"

    def get(self, request, pk):
        empleado = get_object_or_404(Empleado, pk=pk)
        return render(request, "rrhh/empleado/baja_confirm.html",
                      {"empleado": empleado, "nuevo_estado": self.nuevo_estado})

    def post(self, request, pk):
        empleado = get_object_or_404(Empleado, pk=pk)
        if empleado.estado == self.nuevo_estado:
            messages.info(request, "El empleado ya tenía ese estado.")
        else:
            empleado.estado = self.nuevo_estado
            empleado._audit_accion = "Dio de baja" if self.nuevo_estado == "INACTIVO" else "Reactivó"
            empleado.save(update_fields=["estado"])
            messages.success(request, f"{empleado.nombre_completo}: estado {self.nuevo_estado}.")
        return redirect("empleado_detail", pk=pk)
