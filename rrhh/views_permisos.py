from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, ListView

from .forms import PermisoForm
from .models import Permiso


class PermisoListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    permission_required = "rrhh.view_permiso"
    paginate_by = 15
    context_object_name = "permisos"

    def get_template_names(self):
        if self.request.headers.get("HX-Request"):
            return ["rrhh/permiso/_tabla.html"]
        return ["rrhh/permiso/list.html"]

    def get_queryset(self):
        qs = Permiso.objects.select_related("empleado", "aprobado_por")
        self.estado = self.request.GET.get("estado", "TODOS")
        if self.estado in dict(Permiso.ESTADOS):
            qs = qs.filter(estado=self.estado)
        self.q = self.request.GET.get("q", "").strip()
        for t in self.q.split():
            qs = qs.filter(Q(empleado__nombre1__icontains=t) | Q(empleado__nombre2__icontains=t)
                           | Q(empleado__apellido1__icontains=t) | Q(empleado__apellido2__icontains=t))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(estado=self.estado, q=self.q, estados=Permiso.ESTADOS,
                   qs_base=urlencode({"q": self.q, "estado": self.estado}))
        return ctx


class PermisoCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    model = Permiso
    form_class = PermisoForm
    permission_required = "rrhh.add_permiso"
    template_name = "rrhh/permiso/form.html"
    success_url = reverse_lazy("permiso_list")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"Permiso registrado por {self.object.dias} día(s). Estado: Pendiente.")
        return response


class PermisoDecisionView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Aprobar / Rechazar (solo POST, solo si está Pendiente)."""
    permission_required = "rrhh.aprobar_permiso"
    http_method_names = ["post"]
    nuevo_estado = "Aprobado"

    def post(self, request, pk):
        permiso = get_object_or_404(Permiso, pk=pk)
        if permiso.estado != "Pendiente":
            messages.warning(request, "Ese permiso ya fue resuelto.")
        else:
            permiso.estado = self.nuevo_estado
            permiso.aprobado_por = request.user
            permiso._audit_accion = "Aprobó permiso" if self.nuevo_estado == "Aprobado" else "Rechazó permiso"
            permiso.save(update_fields=["estado", "aprobado_por"])
            messages.success(request, f"Permiso de {permiso.empleado.nombre_completo}: {self.nuevo_estado}.")
        return redirect("permiso_list")
