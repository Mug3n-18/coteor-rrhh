from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from .forms import AguinaldoPrimaForm
from .models import AguinaldoPrima


class AguinaldoListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    permission_required = "rrhh.view_aguinaldoprima"
    paginate_by = 20
    context_object_name = "registros"
    template_name = "rrhh/aguinaldo/list.html"

    def get_queryset(self):
        qs = AguinaldoPrima.objects.select_related("empleado").order_by("-gestion", "tipo", "empleado__apellido1")
        self.gestion = self.request.GET.get("gestion", "")
        if self.gestion.isdigit():
            qs = qs.filter(gestion=int(self.gestion))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["gestion"] = self.gestion
        ctx["gestiones"] = AguinaldoPrima.objects.order_by("-gestion").values_list("gestion", flat=True).distinct()
        return ctx


class AguinaldoCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    permission_required = "rrhh.add_aguinaldoprima"
    model = AguinaldoPrima
    form_class = AguinaldoPrimaForm
    template_name = "rrhh/aguinaldo/form.html"
    success_url = reverse_lazy("aguinaldo_list")

    def form_valid(self, form):
        response = super().form_valid(form)
        o = self.object
        messages.success(self.request, f"{o.tipo} {o.gestion} de {o.empleado.nombre_completo}: "
                                       f"Bs {o.liquido_pagable} líquidos ({o.dias_trabajados} días).")
        return response


class AguinaldoUpdateView(LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    """Editar recalcula con las mismas reglas; conserva el último sueldo registrado."""
    permission_required = "rrhh.change_aguinaldoprima"
    model = AguinaldoPrima
    form_class = AguinaldoPrimaForm
    template_name = "rrhh/aguinaldo/form.html"
    success_url = reverse_lazy("aguinaldo_list")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["titulo"] = f"Editar {self.object.tipo} {self.object.gestion}"
        return ctx

    def form_valid(self, form):
        form.instance._audit_accion = "Editó aguinaldo/prima"   # queda en Auditoría
        response = super().form_valid(form)
        messages.success(self.request, f"{self.object.tipo} {self.object.gestion} actualizado: "
                                       f"Bs {self.object.liquido_pagable} líquidos.")
        return response


class AguinaldoDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    permission_required = "rrhh.delete_aguinaldoprima"
    model = AguinaldoPrima
    template_name = "rrhh/aguinaldo/confirm_delete.html"
    success_url = reverse_lazy("aguinaldo_list")

    def form_valid(self, form):
        self.object._audit_accion = "Eliminó aguinaldo/prima"  # queda en Auditoría
        messages.success(self.request, f"{self.object.tipo} {self.object.gestion} de "
                                       f"{self.object.empleado.nombre_completo} eliminado.")
        return super().form_valid(form)
